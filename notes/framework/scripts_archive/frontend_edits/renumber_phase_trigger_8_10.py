"""After main added its own interfaces.md Section 8.9 ("Where the page is opened"), the preview's phase trigger became
Section 8.10: every reference to it as Section 8.9 changes, and only those (a line naming Section 8.9 and the phase
trigger, code 77, the preview's settings or next_trace_s). Argument: the work tree.
"""
import pathlib
import re
import subprocess
import sys

root = pathlib.Path(sys.argv[1])
key = re.compile(r"phase|preview|GEN_REFERENCE|generator|next_trace|gen_ref|trigger", re.I)
files = subprocess.run(["git", "-C", str(root), "grep", "-l", "Section 8.9", "--", "engine", "gateway", "frontend",
                        "notes/framework/interfaces.md", "notes/framework/scripts_archive/README.md"],
                       capture_output=True, text=True).stdout.split()
total = 0
for rel in files:
    p = root / rel
    b = p.read_bytes()
    crlf = b"\r\n" in b
    lines = b.decode("utf-8").replace("\r\n", "\n").split("\n")
    n = 0
    for i, line in enumerate(lines):
        if "Section 8.9" in line and "Section 8.9 (" not in line.replace("Section 8.9 (the page", "") and key.search(line):
            if "Where the page" in line or "network" in line.lower():
                continue
            lines[i] = line.replace("Section 8.9", "Section 8.10")
            n += 1
    if n:
        s = "\n".join(lines)
        p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
        print(f"{rel}: {n} lines")
        total += n
print("lines changed:", total)

# By hand afterwards: gateway/src/wiring.cpp, the preview hook's comment, whose "Section 8.9" sits on the line after
# the words "phase trigger" (so the line test above did not take it).
