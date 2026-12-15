"""framework_plan.md: order tracking put on hold by the user as not practical for the program - one sentence at the end
of Section 25's paragraph on what the program has of it, and Table 29's row (Section 20). Each passage must match
exactly once, or nothing is written. Run from this folder."""
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parent.parent / "framework_plan.md"
EDITS = [
    ("on it, the track against RPM with arming by RPM steps, and a check of them on a known signal.\n",
     "on it, the track against RPM with arming by RPM steps, and a check of them on a known signal. The user put order\n"
     "tracking on hold as not practical for the program.\n"),
    ("| Order tracking with a tachometer | Partly Daqarta, an RPM counter and a CPM axis [M5, dw_kkrr, dw_0xcc] | To build |",
     "| Order tracking with a tachometer | Partly Daqarta, an RPM counter and a CPM axis [M5, dw_kkrr, dw_0xcc] | To build; on "
     "hold, the user's decision (Section 25) |"),
]


def main():
    raw = PLAN.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        sys.exit("plan: mixed line endings; nothing written")
    text = raw.replace("\r\n", "\n")
    for old, new in EDITS:
        if text.count(old) != 1:
            sys.exit(f"plan: a passage found {text.count(old)} times, expected 1:\n{old[:100]}\nnothing written")
        text = text.replace(old, new)
    PLAN.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
    print("plan: order tracking on hold in Section 25 and Table 29")


if __name__ == "__main__":
    main()
