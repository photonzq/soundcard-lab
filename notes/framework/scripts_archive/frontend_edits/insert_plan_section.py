"""Insert a drafted section into framework_plan.md before its References. The section's first line (its "## N."
heading) marks it: a section already there is left alone, so the script can be run again. The plan keeps the line
ends it has in the checkout.
Run:  python insert_plan_section.py <section.md>
"""
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parents[2] / "framework_plan.md"
CRLF, LF = "\r\n", "\n"


def main():
    sec = open(sys.argv[1], encoding="utf-8", newline="").read().replace(CRLF, LF)
    marker = sec.split(LF, 1)[0]
    assert marker.startswith("## "), marker
    bad = [c for c in sec if ord(c) < 32 and c != LF]
    assert not bad, bad
    raw = open(PLAN, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    if marker in t:
        print("already there:", marker)
        return
    anchor = LF + "## References" + LF
    assert t.count(anchor) == 1, t.count(anchor)
    t = t.replace(anchor, LF + sec.rstrip(LF) + LF + anchor)
    with open(PLAN, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print("framework_plan.md:", marker, "in place")


if __name__ == "__main__":
    main()
