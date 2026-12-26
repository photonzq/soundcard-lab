"""Inserts the rows of the live checks' scripts (plan Section 155.12) into the scripts archive's index
(scripts_archive/README.md), after the row of scope_interp/readme_halfband_drawing_155.py. Argument: the path of
README.md.
"""
import sys

AFTER = "| `scope_interp/readme_halfband_drawing_155.py` | These rows. Argument: this index's path. | Historical |"
ROWS = [
    "| `scope_interp/edit_meters_live_check_csv.py` | `frontend/checks/meters_live_check.py` after its first live run "
    "with the meters' true peaks (plan Section 155.12): the peak's row of the Save CSV table read under the name of "
    "the method in force (`true peak (FS)` unless the samples), and that name checked. Argument: the check's path. "
    "| Historical |",
    "| `scope_interp/section_155_12.md` | The text of plan Section 155.12 as inserted: the live checks of the scope's "
    "curve and the meters' true peaks, their results and the failures that have nothing to do with them. "
    "| Historical |",
    "| `scope_interp/plan_155_12.py` | Inserts plan Section 155.12 at the end of Section 155. Argument: the plan's "
    "path. | Historical |",
    "| `scope_interp/commit_live_checks_155.py` | Commits the check's fix and then the notes in two commits, as "
    "`scope_interp/commit_case_e_155.py` does. Arguments: the repository root and the private index's path. "
    "| Historical |",
    "| `scope_interp/readme_live_checks_155.py` | These rows. Argument: this index's path. | Historical |",
]


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in t else "\n"
    lines = t.split(nl)
    if ROWS[0] in lines:
        sys.exit("the rows are there already")
    at = [i for i, s in enumerate(lines) if s == AFTER]
    if len(at) != 1:
        sys.exit("the row to insert after is not there once")
    lines[at[0] + 1:at[0] + 1] = ROWS
    open(path, "w", encoding="utf-8", newline="").write(nl.join(lines))
    print("rows inserted after line", at[0] + 1)


if __name__ == "__main__":
    main()
