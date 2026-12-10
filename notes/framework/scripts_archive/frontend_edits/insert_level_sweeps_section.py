"""Insert Section 33 of framework_plan.md (level sweeps of more quantities) before its References, from a drafted
Markdown file given as the argument. The plan keeps the line ends it has in the checkout; a section already there is
left alone, so the script can be run again.
Run:  python insert_level_sweeps_section.py <plan_section.md>
"""
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parents[2] / "framework_plan.md"
CRLF, LF = "\r\n", "\n"
MARKER = "## 33. Level sweeps of more quantities"


def main():
    sec = open(sys.argv[1], encoding="utf-8", newline="").read().replace(CRLF, LF)
    bad = [c for c in sec if ord(c) < 32 and c != LF]
    assert not bad, bad
    raw = open(PLAN, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    if MARKER in t:
        print("already there")
        return
    anchor = LF + "## References" + LF
    assert t.count(anchor) == 1, t.count(anchor)
    t = t.replace(anchor, LF + sec.rstrip(LF) + LF + anchor)
    with open(PLAN, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print("framework_plan.md: Section 33 in place")


if __name__ == "__main__":
    main()
