"""Moves item 18 (Unix-domain sockets without a path) of research_records/android_port/android_facts.md from before
item 17 (ABI) to after it, before the closing list of the three most decisive facts, so that the items run in order.
Run from that folder. No arguments. (Run once, as written here, after the item had been inserted in the wrong place.)
"""
from pathlib import Path

p = Path("android_facts.md")
t = p.read_text(encoding="utf-8")
start = t.index("**18. Unix-domain sockets without a path**")
end = t.index("**17. ABI.**")
block = t[start:end]
t = t[:start] + t[end:]
anchor = "## The three most decisive facts"
i = t.index(anchor)
t = t[:i] + block + t[i:]
p.write_text(t, encoding="utf-8")
print("moved;", t.index("**17. ABI.**") < t.index("**18. Unix-domain"))
