"""Moves the text of the zero-run check from plan Section 70 to Section 71, after the slip test took Section 70 on the
main line: renames the section's headings and its pointers in the files beside this script (section71.md,
section33_interfaces.md, notes_zero_runs.py, fig_zero_runs.py) and in the live record, points the section at the slip
test, and updates the archive's README intro in notes_zero_runs.py. Each piece must occur as counted; line endings are
kept. Argument: the repository root.

    python renumber_zero_runs.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent


def edit(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new, count in pairs:
        n = t.count(old)
        if n != count:
            raise SystemExit(f"{path.name}: {old[:60]!r} found {n} times, expected {count}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{path.name}: {len(pairs)} edits")


SLIP_TEST = """interface, with no pilot signal and no particular routing. The engine now looks for these runs on every input
channel and reports them; it flags them only, and leaves the samples and the measurement as they are.
"""
SLIP_TEST_NEW = """interface, with no pilot signal and no particular routing. The engine now looks for these runs on every input
channel and reports them; it flags them only, and leaves the samples and the measurement as they are. The slip test of
Section 70 counts slips over openings made for that purpose; this check watches every measurement.
"""
TIMES = """opened, as in Section 69.5 (four of five at 23 to 27 s, one at 3.6 s)."""
TIMES_NEW = """opened; Section 69.5 found four of five at 23 to 27 s and one at 3.6 s, and the slip test's first trial one at
1.54 s (Section 70.1)."""
ANALOG = """possible ways to see a slip in an analog loop, and are not built."""
ANALOG_NEW = """possible ways to see a slip in an analog loop during a measurement, and are not built; the slip test of Section 70
sees such slips in its own openings as lasting phase steps."""

OLD_INTRO_NEW = """lock-in stability, its link and its slips, and the check for runs of exact zeros (plan Sections 24.6, 65 to 67, 69 and
70)."""
NEW_INTRO_NEW = """lock-in stability, its link, its slips and the slip test, and the check for runs of exact zeros (plan Sections 24.6,
65 to 67 and 69 to 71)."""


def main():
    edit(HERE / "section71.md", [
        ("## 70. Runs of exact zeros", "## 71. Runs of exact zeros", 1),
        ("### 70.1 ", "### 71.1 ", 1),
        ("### 70.2 ", "### 71.2 ", 1),
        ("### 70.3 ", "### 71.3 ", 1),
        ("worked out in Section 70.3.", "worked out in Section 71.3.", 1),
        (SLIP_TEST, SLIP_TEST_NEW, 1),
        (TIMES, TIMES_NEW, 1),
        (ANALOG, ANALOG_NEW, 1),
    ])
    edit(HERE / "section33_interfaces.md", [
        ("framework_plan.md, Sections 69 and 70;", "framework_plan.md, Sections 69 and 71;", 1),
        ("plan Section 70.3)", "plan Section 71.3)", 1),
        ("framework_plan.md, Section 70.3.", "framework_plan.md, Section 71.3.", 1),
    ])
    edit(HERE / "notes_zero_runs.py", [
        ("Inserts plan Section 70 (section70.md beside this script)",
         "Inserts plan Section 71 (section71.md beside this script)", 1),
        ('section("section70.md")', 'section("section71.md")', 1),
        ("Figure 171 of plan Section 70:", "Figure 171 of plan Section 71:", 1),
        ("Inserts plan Section 70 and `interfaces.md` Section 33", "Inserts plan Section 71 and `interfaces.md` Section 33", 1),
        ("| `e2x2_rate/section70.md` | The text of plan Section 70, as inserted. | Plan |",
         "| `e2x2_rate/section71.md` | The text of plan Section 71, as inserted. | Plan |", 1),
        ("| Plan Section 70.3 |", "| Plan Section 71.3 |", 1),
        (OLD_INTRO_NEW, NEW_INTRO_NEW, 1),
    ])
    edit(HERE / "fig_zero_runs.py", [("(framework_plan.md, Section 70)", "(framework_plan.md, Section 71)", 1)])
    edit(ROOT / "notes" / "framework" / "research_records" / "e2x2_link" / "zero_runs" / "live_openings.txt",
         [("(framework_plan.md, Section 70.3, Table 138)", "(framework_plan.md, Section 71.3, Table 138)", 1)])


if __name__ == "__main__":
    main()
