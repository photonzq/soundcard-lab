"""Adds to plan Section 69.5, and to its inserted copy section69_5.md, that runs of exact zeros on the inputs do not
reveal the slip in a measurement through the converters (the user's conclusion, after a check for such runs was built
and taken out again), and adds this script's row to the archive's README. Each anchor must occur exactly once; the
files' line endings are kept. Argument: the repository root.

    python edit_slip_not_by_zeros.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent
NOTES = ROOT / "notes" / "framework"


def edit(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:70]!r}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{path.name}: {len(pairs)} edits")


OLD = """program correct its alignment; and report the behaviour, with these recordings, to the interface's maker.
"""
NEW = """program correct its alignment; and report the behaviour, with these recordings, to the interface's maker. Runs of
exact zeros on the inputs do not reveal the slip in a measurement through the converters: in both slips of Table 135
the digital loop returned the inserted frames as exact zeros, but the analog input 1 had no run of even 8 exact zeros,
only a dip of two or three cycles and the same lasting step (`research_records/e2x2_link/run_fixed` and `slip192_2`),
because the silence passes the device's converters and comes back with their noise.
"""

ROW_ANCHOR = "| `e2x2_rate/section69_5.md` | The text of plan Section 69.5, as inserted. | Plan |\n"
ROWS = ROW_ANCHOR + ("| `e2x2_rate/edit_slip_not_by_zeros.py` | Adds to plan Section 69.5, and to its inserted copy, that "
                     "runs of exact zeros on the inputs do not reveal the slip in a measurement through the converters. "
                     "| Historical |\n")


def main():
    edit(NOTES / "framework_plan.md", [(OLD, NEW)])
    edit(HERE / "section69_5.md", [(OLD, NEW)])
    edit(NOTES / "scripts_archive" / "README.md", [(ROW_ANCHOR, ROWS)])


if __name__ == "__main__":
    main()
