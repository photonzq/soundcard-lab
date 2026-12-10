"""Insert interfaces.md Section 26.6 (harmonics on the Meters page) after Section 26.5, before the References, from a
drafted file; add a pointer to it in Section 19.2's column table and Section 19.3. Keeps the note's line ends; skips
parts already applied."""
import sys
from pathlib import Path

NOTE = Path(sys.argv[2])
CRLF, LF = "\r\n", "\n"


def main():
    sub = open(sys.argv[1], encoding="utf-8", newline="").read().replace(CRLF, LF).rstrip(LF)
    raw = open(NOTE, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    if "### 26.6 Harmonics on the Meters page" not in t:
        anchor = LF + "## References" + LF
        assert t.count(anchor) == 1
        t = t.replace(anchor, LF + sub + LF + anchor)
    old = "| 26 to 31 | Zero, room for later columns |"
    new = "| 26 to 31 | Zero, room for later columns; from layout version 3, the harmonic readings of Section 26.6 in columns 26 to 35 of 48 |"
    if new not in t:
        assert t.count(old) == 1
        t = t.replace(old, new)
    old = "| 81 | `METERS_RESET` | none | none | none | Starts Leq, the largest Fast levels and the holds again |"
    new = old + "\n| 82 | `METERS_HARMONICS` | none | as in Section 26.6 | as in Section 26.6 | Switches the meters' harmonic readings on or off (Section 26.6) |"
    if new not in t:
        assert t.count(old) == 1
        t = t.replace(old, new)
    with open(NOTE, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print("Section 26.6 and its pointers in place")


if __name__ == "__main__":
    main()
