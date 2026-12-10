"""Insert a drafted section into a note before its References: framework_plan.md, or the note given as the second
argument (for example interfaces.md). The section's first line (its "## N." heading) marks it: a section already
there is left alone, so the script can be run again. The note keeps the line ends it has in the checkout.
Run:  python insert_plan_section.py <section.md> [<note.md>]
"""
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parents[2] / "framework_plan.md"
CRLF, LF = "\r\n", "\n"


def main():
    note = Path(sys.argv[2]) if len(sys.argv) > 2 else PLAN
    sec = open(sys.argv[1], encoding="utf-8", newline="").read().replace(CRLF, LF)
    marker = sec.split(LF, 1)[0]
    assert marker.startswith("## "), marker
    bad = [c for c in sec if ord(c) < 32 and c != LF]
    assert not bad, bad
    raw = open(note, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    if marker in t:
        print("already there:", marker)
        return
    anchor = LF + "## References" + LF
    assert t.count(anchor) == 1, t.count(anchor)
    t = t.replace(anchor, LF + sec.rstrip(LF) + LF + anchor)
    with open(note, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print(f"{note.name}:", marker, "in place")


if __name__ == "__main__":
    main()
