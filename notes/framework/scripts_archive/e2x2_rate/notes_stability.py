"""Inserts plan Section 67 (section67.md beside this script) before the References, a pointer to it at the end of
Section 65.4, and in the archive's README the protocol script's row brought up to date (the phase-step search, the
fourth figure, the setup note) and this change's rows. Each anchor must occur exactly once; the files' line endings are
kept. Argument: the repository root.

    python notes_stability.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent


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
    print(f"{path.relative_to(ROOT)}: {len(pairs)} edits")


POINTER_OLD = "USB audio driver at the time of a step."
POINTER_NEW = ("USB audio driver at the time of a step. Section 67 analyses a lock-in record of 2.15 h at 192 kHz in which\n"
               "the alignment held.")

ROW_OLD = ("plain checks of the deviation code on synthetic data. Argument: the CSV (default "
           "`../research_records/lockin_stability/lockin_stream-20261212-231246.csv`). | Figures 147 to 149 of "
           "`../framework_plan.md` (`framework_lockin_stab_record`, `_minute`, `_adev`); "
           "`../research_records/lockin_gain_stability_output.txt` |")
ROW_NEW = ("plain checks of the deviation code on synthetic data; the search for lasting steps in the phase, sized against a "
           "slip of two USB packets (Eqs. 252 and 253), and the phase over the whole record. Arguments: the CSV (default "
           "`../research_records/lockin_stability/lockin_stream-20261212-231246.csv`), a suffix for the figures' names "
           "and a setup note (lines separated by `|`) for another record. | Figures 147 to 149 of `../framework_plan.md` "
           "(`framework_lockin_stab_record`, `_minute`, `_adev`); `../research_records/lockin_gain_stability_output.txt`; "
           "for the second record (suffix `e2x2_192k`) Figures 164 to 167 and "
           "`../research_records/lockin_gain_stability_output_e2x2_192k.txt` |")

ROWS_ANCHOR = "| `e2x2_rate/section66.md` | The text of plan Section 66, as inserted. | Plan |\n"
ROWS_NEW = ROWS_ANCHOR + """| `e2x2_rate/edit_stability_labels.py` | `lockin_gain_stability.py` for a second record: the figures' input labels and setup note from the command line, and the phase over the whole record as a fourth figure (plan Section 67). | Historical |
| `e2x2_rate/phase_line_fit.py` | The phase line with a period of 114 s in the second record: the largest line of each phase's and level's spectrum between 4 and 50 mHz, then a sinusoid with a smooth drift fitted to the phases, their difference and the levels. Argument: the CSV. | Plan Section 67.3; `../research_records/lockin_stability/phase_line_fit_output_e2x2_192k.txt` |
| `e2x2_rate/notes_stability.py` | Inserts plan Section 67 from the file beside it, a pointer at the end of Section 65.4, and these rows. | Historical |
| `e2x2_rate/section67.md` | The text of plan Section 67, as inserted. | Plan |
| `../research_records/lockin_stability/lockin_stream-20261213-175153.csv` | The second lock-in record: the E2x2 at 192 kHz, 7735 s, as the Lock-in page saved it. | Plan Section 67 |
"""


def main():
    plan = ROOT / "notes" / "framework" / "framework_plan.md"
    section = (HERE / "section67.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    edit(plan, [(POINTER_OLD, POINTER_NEW), ("\n## References\n", "\n" + section + "\n## References\n")])
    edit(HERE / "section65.md", [(POINTER_OLD, POINTER_NEW)])
    edit(ROOT / "notes" / "framework" / "scripts_archive" / "README.md", [(ROW_OLD, ROW_NEW), (ROWS_ANCHOR, ROWS_NEW)])


if __name__ == "__main__":
    main()
