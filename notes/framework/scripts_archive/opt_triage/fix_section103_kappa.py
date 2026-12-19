"""Plan Section 103.2: the sentence on how far a lock-in output's mean lies above its deviation now gives the values this
section measured (2.7 x 10^4 to 2.3 x 10^5, Section 103.4) instead of an unsourced range; in the plan and in the
archived section103.md. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
here = Path(__file__).resolve().parent
OLD = """over the deviation (their Eq. 2.2, p. 244). A lock-in's output usually has a mean $10^4$ to $10^7$ times its deviation;
at $\\kappa = 10^5$ and $N = 2^{20}$ the bound is"""
NEW = """over the deviation (their Eq. 2.2, p. 244). The outputs measured in Section 103.4 had means $2.7 \\times 10^4$ to
$2.3 \\times 10^5$ times their deviations; at $\\kappa = 10^5$ and $N = 2^{20}$ the bound is"""
for p in (root / "notes/framework/framework_plan.md", here / "section103.md"):
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    if s.count(OLD) != 1:
        sys.exit(f"{p.name}: the sentence is not there once")
    p.write_bytes(s.replace(OLD, NEW).replace("\n", eol).encode("utf-8"))
    print("edited", p.name)
