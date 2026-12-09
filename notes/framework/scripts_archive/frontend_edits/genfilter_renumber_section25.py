"""The generator filter's contract moved from interfaces.md Section 24 to Section 25: renames the references in the
files of this feature, leaving every other reference to a Section 24 as it is. Keeps line endings.
Usage: python renumber.py <repository root>"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1])
FILES = ["frontend/gateway.py", "frontend/scm_client/layout.py", "frontend/scm_client/genfilter.py",
         "frontend/web/genfilter.js", "frontend/web/generator.js", "frontend/web/fra.js"]
KEEP = ("loop delay of Eq. (41)",)  # a reference to the plan's Section 24.1, not to the contract
for rel in FILES:
    p = ROOT / rel
    lines = p.read_bytes().decode("utf-8").split("\n")
    n = 0
    for i, line in enumerate(lines):
        if "Section 24" in line and not any(k in line for k in KEEP):
            lines[i], k = re.subn(r"Section 24(?=[.\s):,]|$)", "Section 25", line)
            n += k
    p.write_bytes("\n".join(lines).encode("utf-8"))
    print(rel, n)
