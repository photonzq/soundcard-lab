"""Corrects two sentences of the draft of plan Section 159.42 (section159_address_block.md) before its insertion:
the link of "this phone only" that the app reads, and when the app fills its network list again (onResume).
Usage: python fix_section159_address_block_draft.py <section159_address_block.md>
"""
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8", newline="").read()
def rep(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit(f"expected one of {old[:60]!r}, found {s.count(old)}")
    s = s.replace(old, new)
rep("""3. The gateway's links as they are, only where neither rule leaves a link. That is the case of "this phone only",
   whose only link is 127.0.0.1 (with `[::1]` on the same line where IPv6 is ticked).""",
"""3. The gateway's links as they are, only where neither rule leaves a link. That is the case of "this phone only",
   whose link the app reads is 127.0.0.1 (where IPv6 is ticked the gateway adds `[::1]` on the same line, which the
   app does not take).""")
rep("""The gateway writes its lines once, when it starts, and the app's network list is the one shown when Start was pressed.
Where the phone changes network while the programs run, both stay as they were until the programs are started again;
the corrections leave that as it was.""",
"""The gateway writes its lines once, when it starts. Where the phone changes network while the programs run, the links
from the gateway's line stay as they were until the programs are started again, while the app's network list, from
which rule 2 takes its addresses, is filled again each time the screen comes back (`onResume`). The corrections leave
that as it was.""")
open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")
