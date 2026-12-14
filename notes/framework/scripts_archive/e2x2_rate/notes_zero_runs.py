"""Inserts plan Section 71 (section71.md beside this script) and interfaces.md Section 33 (section33_interfaces.md)
before each note's References, adds the input's runs of exact zeros to interfaces.md's state row, Section 8.4 (the
status, Table 8.4 and the gateway's own counts) and the Input panel's paragraph, and adds this change's rows to the
archive's README. Each anchor must occur exactly once; the files' line endings are kept. Argument: the repository root.

    python notes_zero_runs.py <repository root>"""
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


def section(name):
    return (HERE / name).read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"


REFS = "\n## References\n"

# interfaces.md, the state row
OLD_DETAIL = ("`status_detail` (text, usually empty: what the status sums up, at present the counts of the breaks in the "
              "input; the pages put it in the status line's tooltip)")
NEW_DETAIL = ("`status_detail` (text, usually empty: what the status sums up, at present the counts of the breaks in the "
              "input or the input's runs of exact zeros, Section 33.3; the pages put it in the status line's tooltip)")
OLD_COUNTERS = "`counters` with the counters of the stream status record; or null)"
NEW_COUNTERS = ("`counters` with the counters of the stream status record and, for the input, `zero_runs`, the gateway's "
                "count of the input's runs of exact zeros, with `zero_run_last` beside `counters` (Section 33.2); or null)")

# interfaces.md, Section 8.4
OLD_SILENT_END = """silent" rather than "no data" (ui_audit.md, REN-3).

*Table 8.4."""
NEW_SILENT_END = """silent" rather than "no data" (ui_audit.md, REN-3).

The status says "running, runs of exact zeros in the input" (caution colour) while the gateway's count of the input's
runs of exact zeros (Section 33) is above zero; `status_detail` gives the count and the last run. The stream's own
state, a silent input and a break in the input are said before it, and the counters' reset of the input clears it.

*Table 8.4."""
OLD_TABLE_CELL = "Input panel: the × beside the clipped samples |"
NEW_TABLE_CELL = "Input panel: the × at the end of the clipped samples and the runs of exact zeros |"
OLD_MISSED = """0 as well (`generator.cpp`, `counters_message`; `gen_check.cpp` part 5). The preview's count of missed output frames is
not reset."""
NEW_MISSED = """0 as well (`generator.cpp`, `counters_message`; `gen_check.cpp` part 5). The gateway's count of the input's runs of
exact zeros (Section 33.2) is its own as well, and the same reset sets it to 0 (`gen_check.cpp` part 7). The preview's
count of missed output frames is not reset."""

# interfaces.md, the Input panel's paragraph
OLD_PANEL = """It stands on a line of its own under the levels, which stays while the levels are rebuilt: "Clipped samples"
and the count, in the error colour above zero, then a × that sends the input's counters reset (`counters`
`reset` `input`, code 66 bit 0), as Reset counters in the Engine panel does, so that every count of the input
stream returns to zero (the user's choice: one reset for all the input's counts); its reply shows on the
Engine panel's line. The × is off while the count is zero or unknown, and the line reads "Clipped samples -"
without an input stream."""
NEW_PANEL = """It stands on a line of its own under the levels, which stays while the levels are rebuilt: "Clipped samples"
and the count, in the error colour above zero, then "Zero runs" and the count of the input's runs of exact zeros, in
the caution colour above zero (Section 33.4), then a × that sends the input's counters reset (`counters`
`reset` `input`, code 66 bit 0), as Reset counters in the Engine panel does, so that every count of the input
stream returns to zero, the runs of exact zeros included (the user's choice: one reset for all the input's counts);
its reply shows on the Engine panel's line. The × is off while both counts are zero or unknown, and the line reads
"Clipped samples - · Zero runs -" without an input stream."""

# the archive's README
OLD_INTRO = """Scripts of the exclusive-mode rate choice, the measurement band above DC's main lobe and the E2x2 test setup (plan
Sections 24.6, 65 and 66)."""
NEW_INTRO = """Scripts of the exclusive-mode rate choice, the measurement band above DC's main lobe, the E2x2 test setup, its
lock-in stability, its link, its slips and the slip test, and the check for runs of exact zeros (plan Sections 24.6,
65 to 67 and 69 to 71)."""
ROW_ANCHOR = ("| `../research_records/e2x2_loopback/` | The logs of the browser loopback check at 192 kHz (the run with the "
              "alignment slip) and at 48 kHz, and of `fra_phase_probe2.py` at 192 kHz, with the work and log folders "
              "written `<work>` and `<logs>`. | Plan Sections 65.2 and 65.4 |\n")
ROWS = ROW_ANCHOR + """| `e2x2_rate/fig_zero_runs.py` | Figure 171 of plan Section 71: the states of the check for runs of exact zeros on one input channel (state diagram, layout check). No argument. | `framework_zero_runs` |
| `e2x2_rate/notes_zero_runs.py` | Inserts plan Section 71 and `interfaces.md` Section 33 from the files beside it, the runs of exact zeros in `interfaces.md`'s state row, Section 8.4 and the Input panel's paragraph, and these rows. | Historical |
| `e2x2_rate/renumber_zero_runs.py` | Moved the check's text from plan Section 70 to Section 71 in the files beside it, after the slip test took Section 70, and pointed it at the slip test; run before `notes_zero_runs.py`. | Historical |
| `e2x2_rate/section71.md` | The text of plan Section 71, as inserted. | Plan |
| `e2x2_rate/section33_interfaces.md` | The text of `interfaces.md` Section 33, as inserted. | Interfaces |
| `../research_records/e2x2_link/zero_runs/live_openings.txt` | The live test of plan Table 138: five openings of the engine with the check on the E2x2 at 192 kHz, its events 25 against the probe's runs of exact zeros, the streams' counters and the five analyses, as printed on the console (the probe's report files were not kept). | Plan Section 71.3 |
"""


def main():
    edit(NOTES / "framework_plan.md", [(REFS, "\n" + section("section71.md") + REFS)])
    edit(NOTES / "interfaces.md", [
        (OLD_DETAIL, NEW_DETAIL),
        (OLD_COUNTERS, NEW_COUNTERS),
        (OLD_SILENT_END, NEW_SILENT_END),
        (OLD_TABLE_CELL, NEW_TABLE_CELL),
        (OLD_MISSED, NEW_MISSED),
        (OLD_PANEL, NEW_PANEL),
        (REFS, "\n" + section("section33_interfaces.md") + REFS),
    ])
    edit(NOTES / "scripts_archive" / "README.md", [(OLD_INTRO, NEW_INTRO), (ROW_ANCHOR, ROWS)])


if __name__ == "__main__":
    main()
