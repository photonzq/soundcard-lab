"""Adds to plan Section 159.42 (framework_plan.md) the user's later choice for the line under the large address block:
the line "Pages:" no longer repeats the addresses while the block shows them, and keeps only the name announced, in
the words "Announced by mDNS-SD as" that the user chose. Each anchor must occur exactly once, else nothing is written;
the plan's own line endings are kept. Run from the repository's root: python <this script>
"""
import sys
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
EDITS = [
    ("""A setting taken out of a preset is therefore set to its new value in the preset instead,
or every build folder made before is configured afresh.
""",
     """A setting taken out of a preset is therefore set to its new value in the preset instead,
or every build folder made before is configured afresh.

**The line under the block keeps only the announced name.** Once the large block showed the addresses, the user asked
that the line "Pages:" under it no longer repeat them, and that the name the gateway's announcement went out under say
how it is announced, in the words "mDNS-SD". While the block shows the addresses, the line now reads only 'Announced by
mDNS-SD as "NAME"' (the name from the gateway's line 'mDNS: "NAME" is announced on the network', or the name after a
conflict), and stays empty until the announcement is made; a TextView keeps the height of one line when it is empty,
so nothing below it moves. Before Start, and while the gateway has not yet given its links, the line shows what the
chosen network and port will give ("Pages, once started: ..."), as before.
"""),
]

data = PLAN.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in data else "\n"
for old, new in EDITS:
    old_n, new_n = old.replace("\n", nl), new.replace("\n", nl)
    if data.count(old_n) != 1:
        sys.exit(f"anchor found {data.count(old_n)} times: nothing written ({old[:50]!r})")
    data = data.replace(old_n, new_n)
PLAN.write_bytes(data.encode("utf-8"))
print("Section 159.42: 1 edit written")
