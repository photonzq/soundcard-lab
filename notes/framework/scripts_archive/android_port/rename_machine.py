"""Names the Linux test computer as the notes name it, in the text of plan Section 159 and its archived copies: each
replacement below swaps the machine's own name for "the Linux test computer" where Sections 159.8 to 159.10 used it.
In framework_plan.md only Section 159 is touched (other sections are left as they are); in the other files the whole
file. Refuses, writing nothing, if a replacement's text occurs more than once in a file or if the machine's name is
still there afterwards. Keeps each file's line endings.

Usage: python rename_machine.py <file> [<file> ...]   (framework_plan.md and section159_*.md files)
"""
import re
import sys
from pathlib import Path

NAME = "NU" + "C"  # spelled in two parts, so that this file does not hold the name it removes
PAIRS = [
    (f"can run over adb from the {NAME}, or", "can run over adb from the Linux test computer, or"),
    (f"or FFTW at first, on the {NAME}.", "or FFTW at first, on the Linux test computer."),
    (f"tools on the {NAME}.", "tools on the Linux test computer."),
    (f"since it needs nothing beyond the {NAME}'s setup.", "since it needs nothing beyond the setup of the Linux test computer."),
    (f"It needs nothing on the {NAME} beyond the JDK,", "It needs nothing on the Linux test computer beyond the JDK,"),
    (f"the newest platform that the {NAME} builds against", "the newest platform that the Linux test computer builds against"),
]

results = []
for arg in sys.argv[1:]:
    p = Path(arg)
    raw = p.read_bytes().decode("utf-8")
    if p.name == "framework_plan.md":
        start = re.search(r"(?m)^## 159\. ", raw).start()
        nxt = re.compile(r"^## \d+\. ", re.M).search(raw, start + 4)
        head, part, tail = raw[:start], raw[start:nxt.start() if nxt else len(raw)], raw[nxt.start() if nxt else len(raw):]
    else:
        head, part, tail = "", raw, ""
    done = 0
    for old, new in PAIRS:
        n = part.count(old)
        if n > 1:
            sys.exit(f"{p.name}: '{old}' occurs {n} times: nothing written")
        if n == 1:
            part = part.replace(old, new)
            done += 1
    if NAME in part:
        sys.exit(f"{p.name}: the name is still there after the replacements: nothing written")
    results.append((p, head + part + tail, done))
for p, text, done in results:
    p.write_bytes(text.encode("utf-8"))
    print(f"{p.name}: {done} replacement(s)")
